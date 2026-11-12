import random

import networkx as nx

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.metrics import cost_ratio
from src.structures_and_data.result import RouteResult


def choose_failed_edge(path, seed):
    if path is None or len(path) < 2:
        return None
    edges_on_path = list(zip(path, path[1:]))
    return random.Random(seed).choice(edges_on_path)


def choose_failed_node(path, seed):
    if path is None or len(path) < 3:
        return None
    intermediate_nodes = path[1:-1]
    return random.Random(seed).choice(intermediate_nodes)


def graph_after_failure(graph, failed_edges=(), failed_nodes=()):
    return nx.restricted_view(graph, failed_nodes, failed_edges)


def choose_failed_element(path, failure_kind, seed):
    if failure_kind == "edge":
        return choose_failed_edge(path, seed)
    if failure_kind == "node":
        return choose_failed_node(path, seed)
    raise ValueError(f"Nieznany rodzaj awarii: {failure_kind}")


def apply_failure(graph, failure_kind, failed_element):
    if failure_kind == "edge":
        return graph_after_failure(graph, failed_edges=[failed_element])
    if failure_kind == "node":
        return graph_after_failure(graph, failed_nodes=[failed_element])
    raise ValueError(f"Nieznany rodzaj awarii: {failure_kind}")


def result_row(scenario, algorithm, phase, result, optimal_cost, route_survived=None):
    found = result.path is not None
    return {
        **scenario,
        "algorithm": algorithm,
        "phase": phase,
        "path": result.path,
        "cost": result.cost if found else None,
        "time_ms": result.time,
        "optimal_cost": optimal_cost,
        "cost_ratio": cost_ratio(result.cost, optimal_cost),
        "disconnected": optimal_cost is None,
        "route_survived": route_survived,
    }


def run_scenario(graph, topology, source, target, failure_kind, seed,
                 aco_params=None, num_ants=20, num_iterations=50,
                 reroute_ants=10, reroute_iterations=10):
    dijkstra_before = dijkstra(graph, source, target)
    aco = AntColonyRouteFinder(graph, seed=seed, **(aco_params or {}))
    aco_before = aco.find_route(source, target, num_ants=num_ants, num_iterations=num_iterations)

    failed_element = choose_failed_element(dijkstra_before.path, failure_kind, seed)

    scenario = {
        "topology": topology,
        "source": source,
        "target": target,
        "seed": seed,
        "failure_kind": failure_kind,
        "failed_element": failed_element,
    }
    optimal_before = dijkstra_before.cost if dijkstra_before.path is not None else None
    rows = [
        result_row(scenario, "dijkstra", "before", dijkstra_before, optimal_before),
        result_row(scenario, "aco", "before", aco_before, optimal_before),
    ]
    if failed_element is None:
        return rows

    failed_graph = apply_failure(graph, failure_kind, failed_element)
    dijkstra_after = dijkstra(failed_graph, source, target)
    aco_after = aco.reroute(failed_graph, source, target,
                            num_ants=reroute_ants, num_iterations=reroute_iterations)
    route_survived = False
    if aco_before.path is not None and nx.is_path(failed_graph, aco_before.path):
        surviving_cost = nx.path_weight(failed_graph, aco_before.path, "weight")
        if surviving_cost < aco_after.cost:
            aco_after = RouteResult(aco_before.path, surviving_cost, aco_after.time, aco_after.history)
            route_survived = True

    optimal_after = dijkstra_after.cost if dijkstra_after.path is not None else None
    rows += [
        result_row(scenario, "dijkstra", "after", dijkstra_after, optimal_after),
        result_row(scenario, "aco", "after", aco_after, optimal_after, route_survived),
    ]
    return rows
