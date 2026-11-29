import pytest
import networkx as nx
from src.algorithms.aco.aco import AntColonyRouteFinder

@pytest.fixture
def simple_graph():
    G = nx.Graph()
    G.add_edge("A", "B", weight=1.0)
    G.add_edge("B", "C", weight=1.0)
    G.add_edge("A", "D", weight=5.0)
    G.add_edge("D", "C", weight=5.0)
    G.add_edge("A", "C", weight=10.0)
    return G

def test_route_start_and_target(simple_graph):
    router = AntColonyRouteFinder(simple_graph, alpha=1.0, beta=1.0, rho=0.1)
    result= router.find_route("A", "C", num_ants=10, num_iterations=20)
    
    assert result.path is not None
    assert result.path[0] == "A"
    assert result.path[-1] == "C"

def test_route_connectivity(simple_graph):
    router = AntColonyRouteFinder(simple_graph)
    result = router.find_route("A", "C", num_ants=10, num_iterations=20)
    
    path = result.path
    for i in range(len(path) - 1):
        u, v = path[i], path[i+1]
        assert simple_graph.has_edge(u, v), f"Krawędź ({u}, {v}) nie istnieje w grafie!"

def test_cost_calculation(simple_graph):
    router = AntColonyRouteFinder(simple_graph)
    result = router.find_route("A", "C", num_ants=10, num_iterations=20)
    
    expected_cost = 0.0
    for i in range(len(result.path) - 1):
        u, v = result.path[i], result.path[i+1]
        expected_cost += simple_graph[u][v]['weight']
        
    assert result.cost == pytest.approx(expected_cost, rel=1e-5)

def test_same_start_and_target(simple_graph):
    router = AntColonyRouteFinder(simple_graph)
    result = router.find_route("A", "A", num_ants=5, num_iterations=5)
    
    if result.path is not None:
        assert result.path == ["A"]
        assert result.cost == 0.0

def test_no_path_exists():
    G = nx.Graph()
    G.add_node("A")
    G.add_node("B")
    
    router = AntColonyRouteFinder(G)
    result = router.find_route("A", "B", num_ants=5, num_iterations=5)
    
    assert result.path is None
    assert result.cost == float('inf')

def test_reroute_functionality(simple_graph):
    router = AntColonyRouteFinder(simple_graph)
    
    result1 = router.find_route("A", "C", num_ants=15, num_iterations=20)
    initial_path = result1.path
    
    simple_graph["A"]["B"]["weight"] = 1000.0
    
    result2 = router.reroute(simple_graph, "A", "C")
    
    assert result2.path is not None
    assert result2.path != initial_path or result2.cost >= 1000.0

def test_same_seed_gives_same_result(simple_graph):
    r1 = AntColonyRouteFinder(simple_graph, seed=42).find_route("A", "C", num_ants=10, num_iterations=20)
    r2 = AntColonyRouteFinder(simple_graph, seed=42).find_route("A", "C", num_ants=10, num_iterations=20)

    assert r1.path == r2.path
    assert r1.cost == r2.cost
    # wszystko poza zmierzonym czasem
    without_time = [[{k: v for k, v in entry.items() if k != "time_ms"} for entry in r.history] for r in (r1, r2)]
    assert without_time[0] == without_time[1]


def test_seed_does_not_touch_global_random(simple_graph):
    import random
    random.seed(123)
    expected = random.random()

    random.seed(123)
    AntColonyRouteFinder(simple_graph, seed=1).find_route("A", "C", num_ants=10, num_iterations=10)
    assert random.random() == expected


def test_time_is_in_ms(simple_graph):
    import time
    t0 = time.perf_counter()
    result = AntColonyRouteFinder(simple_graph, seed=0).find_route("A", "C", num_ants=10, num_iterations=20)
    wall_ms = (time.perf_counter() - t0) * 1000

    assert 0 < result.time <= wall_ms
    assert result.time == pytest.approx(wall_ms, rel=0.5)



def test_reroute_drops_failed_edge_and_keeps_pheromones_symmetric(simple_graph):
    router = AntColonyRouteFinder(simple_graph, seed=0)
    router.find_route("A", "C", num_ants=10, num_iterations=10)

    graph_after_failure = nx.restricted_view(simple_graph, [], [("A", "B")])
    result = router.reroute(graph_after_failure, "A", "C", num_ants=10, num_iterations=10)

    assert ("A", "B") not in router.pheromones
    assert ("B", "A") not in router.pheromones
    assert all(router.pheromones[(u, v)] == router.pheromones[(v, u)] for u, v in router.pheromones)
    assert result.path is not None
    assert ("A", "B") not in zip(result.path, result.path[1:])


def test_reroute_uses_given_number_of_iterations(simple_graph):
    router = AntColonyRouteFinder(simple_graph, seed=0)
    router.find_route("A", "C", num_ants=10, num_iterations=10)

    result = router.reroute(simple_graph, "A", "C", num_ants=5, num_iterations=7)

    assert len(result.history) == 7
