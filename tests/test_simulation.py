import networkx as nx

import pytest

from src.simulation import StableAntColony, choose_failed_element, graph_after_failure, run_scenario
from src.structures_and_data.topology import load_topology

SOURCE, TARGET = "0", "20"


def rows_by_algorithm_and_phase(rows):
    return {(row["algorithm"], row["phase"]): row for row in rows}


def assert_valid_route(path, graph):
    assert path[0] == SOURCE and path[-1] == TARGET
    assert nx.is_path(graph, path)


def test_edge_failure_scenario():
    graph = load_topology("Geant2010")
    rows = run_scenario(graph, "Geant2010", SOURCE, TARGET, failure_kind="edge", seed=0)
    results = rows_by_algorithm_and_phase(rows)

    assert set(results) == {("dijkstra", "before"), ("aco", "before"), ("dijkstra", "after"), ("aco", "after")}

    failed_edge = rows[0]["failed_element"]
    failed_graph = graph_after_failure(graph, failed_edges=[failed_edge])
    dijkstra_after = results[("dijkstra", "after")]
    aco_after = results[("aco", "after")]

    assert not dijkstra_after["disconnected"]
    assert_valid_route(dijkstra_after["path"], failed_graph)
    if aco_after["path"] is not None:
        assert_valid_route(aco_after["path"], failed_graph)

    for row in (dijkstra_after, aco_after):
        if row["path"] is not None:
            route_edges = {frozenset(edge) for edge in zip(row["path"], row["path"][1:])}
            assert frozenset(failed_edge) not in route_edges


def test_node_failure_scenario():
    graph = load_topology("Geant2010")
    rows = run_scenario(graph, "Geant2010", SOURCE, TARGET, failure_kind="node", seed=0)
    results = rows_by_algorithm_and_phase(rows)

    failed_node = rows[0]["failed_element"]
    assert failed_node not in (SOURCE, TARGET)

    failed_graph = graph_after_failure(graph, failed_nodes=[failed_node])
    dijkstra_after = results[("dijkstra", "after")]
    aco_after = results[("aco", "after")]

    assert not dijkstra_after["disconnected"]
    assert_valid_route(dijkstra_after["path"], failed_graph)
    if aco_after["path"] is not None:
        assert_valid_route(aco_after["path"], failed_graph)

    for row in (dijkstra_after, aco_after):
        if row["path"] is not None:
            assert failed_node not in row["path"]


@pytest.mark.parametrize("seed", range(5))
def test_failure_prefers_shared_element_then_aco_route(seed):
    assert choose_failed_element(list("abcd"), list("axcd"), "edge", seed) == (("c", "d"), "common")
    assert choose_failed_element(list("abcd"), list("axcd"), "node", seed) == ("c", "common")

    element, source = choose_failed_element(list("abd"), list("axyd"), "edge", seed)
    assert source == "aco" and element in {("a", "x"), ("x", "y"), ("d", "y")}
    element, source = choose_failed_element(list("abd"), list("axyd"), "node", seed)
    assert source == "aco" and element in {"x", "y"}


def test_shared_edge_is_found_in_both_directions():
    assert choose_failed_element(list("abcz"), list("acbz"), "edge", 0) == (("b", "c"), "common")


def test_dijkstra_route_fails_only_without_aco_candidates():
    assert choose_failed_element(list("abc"), None, "node", 0) == ("b", "dijkstra")
    assert choose_failed_element(list("abc"), list("ac"), "node", 0) == ("b", "dijkstra")
    assert choose_failed_element(list("ac"), list("ac"), "node", 0) == (None, None)
    assert choose_failed_element(list("abc"), list("abc"), "node", 0, excluded=["b"]) == (None, None)


def test_failure_stays_when_other_candidates_disappear():
    route = list("abcdefgh")
    for seed in range(20):
        element, _ = choose_failed_element(route, route, "node", seed)
        shorter = [n for n in route if n in ("a", "h", element) or n in "ce"]
        assert choose_failed_element(route, shorter, "node", seed)[0] == element


def colony_paths(graph, seed, num_ants, num_iterations):
    """Trasy mrówek z pierwszej iteracji."""
    colony = StableAntColony(graph, seed=seed)
    paths = []
    construct = colony._construct_ant_path
    colony._construct_ant_path = lambda s, t: paths.append(construct(s, t)) or paths[-1]
    colony.find_route(SOURCE, TARGET, num_ants, num_iterations)
    return paths


def test_more_ants_or_iterations_do_not_change_earlier_ants():
    graph = load_topology("Geant2010")
    base = colony_paths(graph, 0, num_ants=20, num_iterations=1)
    assert colony_paths(graph, 0, num_ants=25, num_iterations=1)[:20] == base
    assert colony_paths(graph, 0, num_ants=20, num_iterations=3)[:20] == base
    assert colony_paths(graph, 1, num_ants=20, num_iterations=1) != base
