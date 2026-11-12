import pytest
import math
import random
from pathlib import Path

import networkx as nx
from src.algorithms.dijkstra.dijkstra import dijkstra, reroute

DATA_DIR = Path(__file__).parent.parent.parent.parent / "data" / "raw"


@pytest.fixture
def graph():
    #   A --1-- B --2-- D
    #   |       |       |
    #   4       5       1
    #   |       |       |
    #   C --1-- E --3-- F
    G = nx.Graph()
    G.add_weighted_edges_from([
        ("A", "B", 1),
        ("B", "D", 2),
        ("A", "C", 4),
        ("B", "E", 5),
        ("D", "F", 1),
        ("C", "E", 1),
        ("E", "F", 3),
    ])
    return G


def test_shortest_path(graph):
    r = dijkstra(graph, "A", "F")
    assert r.path == ["A", "B", "D", "F"]
    assert r.cost == 4
    assert r.time >= 0


def test_shortest_path2(graph):
    r = dijkstra(graph, "A", "A")
    assert r.path == ["A"]
    assert r.cost == 0


def test_node_not_in_graph(graph):
    r = dijkstra(graph, "A", "Z")
    assert r.path is None
    assert r.cost == math.inf


def test_unreachable_target(graph):
    graph.add_node("X")
    r = dijkstra(graph, "A", "X")
    assert r.path is None
    assert r.cost == math.inf


def test_negative_weight_raises(graph):
    graph.add_edge("A", "F", weight=-1)
    with pytest.raises(ValueError):
        dijkstra(graph, "A", "F")


def test_link_failure_on_path(graph):
    r = reroute(graph, "A", "F", failed_edges=[("B", "D")])
    assert r.path == ["A", "C", "E", "F"]
    assert r.cost == 8


def test_link_failure_off_path(graph):
    r = reroute(graph, "A", "F", failed_edges=[("C", "E")])
    assert r.path == ["A", "B", "D", "F"]
    assert r.cost == 4


def test_link_failure_reversed_order(graph):
    r = reroute(graph, "A", "F", failed_edges=[("D", "B")])
    assert r.path == ["A", "C", "E", "F"]
    assert r.cost == 8


def test_node_failure(graph):
    r = reroute(graph, "A", "F", failed_nodes=["B"])
    assert r.path == ["A", "C", "E", "F"]
    assert r.cost == 8


def test_source_failure(graph):
    r = reroute(graph, "A", "F", failed_nodes=["A"])
    assert r.path is None
    assert r.cost == math.inf


def test_target_disconnected(graph):
    r = reroute(graph, "A", "F", failed_edges=[("D", "F"), ("E", "F")])
    assert r.path is None
    assert r.cost == math.inf


def test_original_graph_unchanged(graph):
    reroute(graph, "A", "F", failed_edges=[("B", "D")], failed_nodes=["C"])
    assert graph.has_edge("B", "D")
    assert "C" in graph
    assert dijkstra(graph, "A", "F").cost == 4


@pytest.mark.parametrize("topology", ["Ans", "Geant2010", "Deltacom"])
def test_matches_networkx(topology):
    G = nx.Graph(nx.read_graphml(DATA_DIR / f"{topology}.graphml"))
    rng = random.Random(0)
    for u, v in G.edges:
        G[u][v]["weight"] = rng.uniform(0.5, 10)

    for s in G:
        for t in G:
            r = dijkstra(G, s, t)
            assert r.cost == pytest.approx(nx.dijkstra_path_length(G, s, t))
            assert r.path[0] == s and r.path[-1] == t
