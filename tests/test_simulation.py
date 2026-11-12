import networkx as nx

from src.simulation import graph_after_failure, run_scenario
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
