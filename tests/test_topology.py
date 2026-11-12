import math

import networkx as nx
import pytest

from src.config import HOP_DELAY_MS, TOPOLOGIES
from src.structures_and_data.topology import build_graph, haversine_km, impute_coords, link_delay_ms, load_topology


def test_haversine_zero():
    assert haversine_km(52.23, 21.01, 52.23, 21.01) == 0


def test_haversine_warsaw_krakow():
    # ~252 km in a straight line
    assert haversine_km(52.2297, 21.0122, 50.0647, 19.9450) == pytest.approx(252, abs=3)


def test_haversine_quarter_meridian():
    # equator to the pole = a quarter of the Earth's circumference
    assert haversine_km(0, 0, 90, 0) == pytest.approx(math.pi * 6371 / 2)


def test_link_delay():
    assert link_delay_ms(0) == HOP_DELAY_MS
    assert link_delay_ms(200) == pytest.approx(1.4 + HOP_DELAY_MS)


def _node(G, n, lat=None, lon=None):
    G.add_node(n, lat=lat, lon=lon, imputed=False)


def test_impute_single_neighbour_chain():
    # A(known) - B(?) - C(?)  -> both get A's coordinates
    G = nx.Graph()
    _node(G, "A", 10, 20)
    _node(G, "B")
    _node(G, "C")
    G.add_edges_from([("A", "B"), ("B", "C")])
    impute_coords(G)
    assert (G.nodes["B"]["lat"], G.nodes["B"]["lon"]) == (10, 20)
    assert (G.nodes["C"]["lat"], G.nodes["C"]["lon"]) == (10, 20)
    assert G.nodes["B"]["imputed"] and G.nodes["C"]["imputed"]
    assert not G.nodes["A"]["imputed"]


def test_impute_mean_of_neighbours():
    G = nx.Graph()
    _node(G, "A", 0, 0)
    _node(G, "B", 10, 20)
    _node(G, "X")
    G.add_edges_from([("A", "X"), ("B", "X")])
    impute_coords(G)
    assert (G.nodes["X"]["lat"], G.nodes["X"]["lon"]) == (5, 10)


def test_impute_impossible_raises():
    G = nx.Graph()
    _node(G, "A")
    _node(G, "B")
    G.add_edge("A", "B")
    with pytest.raises(ValueError):
        impute_coords(G)


def test_build_graph_drops_selfloops_and_parallel_edges():
    raw = nx.MultiGraph()
    raw.add_node(0, Latitude=0.0, Longitude=0.0, label="A")
    raw.add_node(1, Latitude=0.0, Longitude=1.0, label="B")
    raw.add_edge(0, 1)
    raw.add_edge(0, 1)
    raw.add_edge(0, 0)
    G = build_graph(raw)
    assert set(G.nodes) == {"0", "1"}
    assert G.number_of_edges() == 1
    assert G.nodes["0"]["label"] == "A"


def test_build_graph_disconnected_raises():
    raw = nx.Graph()
    raw.add_node(0, Latitude=0.0, Longitude=0.0)
    raw.add_node(1, Latitude=0.0, Longitude=1.0)
    with pytest.raises(ValueError):
        build_graph(raw)


def test_too_many_missing_coords_raises():
    # Airtel: 7 of 16 nodes (43.8%) have no coordinates, above the 11% limit
    with pytest.raises(ValueError):
        load_topology("Airtel")


@pytest.mark.parametrize("topology", TOPOLOGIES)
def test_load_topology_contract(topology):
    G = load_topology(topology)
    assert isinstance(G, nx.Graph) and not G.is_multigraph()
    assert nx.is_connected(G)
    assert nx.number_of_selfloops(G) == 0
    for n, d in G.nodes(data=True):
        assert isinstance(n, str)
        assert -90 <= d["lat"] <= 90 and -180 <= d["lon"] <= 180
    for u, v, d in G.edges(data=True):
        assert d["weight"] >= HOP_DELAY_MS
        assert d["weight"] == pytest.approx(link_delay_ms(d["length_km"]))


def test_deltacom_imputes_missing():
    G = load_topology("Deltacom")
    assert sum(d["imputed"] for _, d in G.nodes(data=True)) == 12
