"""Loading Topology Zoo networks as weighted graphs shared by all algorithms.

Graph contract returned by load_topology():
- undirected nx.Graph, connected, no self-loops, no parallel edges
- node ids are strings
- node attributes: label (str), lat (float), lon (float), imputed (bool)
- edge attributes: weight (float, estimated one-way delay in ms), length_km (float)
"""

import math
from pathlib import Path

import networkx as nx

from src.config import HOP_DELAY_MS, MAX_MISSING_COORDS_FRAC, ROUTE_FACTOR, SPEED_KM_PER_MS

DATA_DIR = Path(__file__).parent.parent.parent / "data" / "raw"
EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two points given in degrees."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def link_delay_ms(length_km):
    """Propagation delay over fibre (longer than the straight line) plus per-hop delay."""
    return length_km * ROUTE_FACTOR / SPEED_KM_PER_MS + HOP_DELAY_MS


def impute_coords(graph):
    """Fill in missing lat/lon with the mean of neighbours that already have them.

    Runs in rounds so that nodes whose neighbours are also missing get filled
    once those neighbours are known. All nodes filled in one round use only
    values known before that round, so the result does not depend on node order.
    """
    missing = {n for n, d in graph.nodes(data=True) if d.get("lat") is None}
    while missing:
        filled = {}
        for n in missing:
            known = [
                (graph.nodes[m]["lat"], graph.nodes[m]["lon"])
                for m in graph[n]
                if m not in missing
            ]
            if known:
                filled[n] = (
                    sum(lat for lat, _ in known) / len(known),
                    sum(lon for _, lon in known) / len(known),
                )
        if not filled:
            raise ValueError(f"Nie da sie uzupelnic wspolrzednych wezlow: {sorted(missing)}")
        for n, (lat, lon) in filled.items():
            graph.nodes[n].update(lat=lat, lon=lon, imputed=True)
        missing -= filled.keys()


def build_graph(raw):
    """Turn a raw Topology Zoo graph into a weighted graph following the contract."""
    G = nx.Graph()
    for n, d in raw.nodes(data=True):
        has_coords = "Latitude" in d and "Longitude" in d
        G.add_node(
            str(n),
            label=d.get("label", str(n)),
            lat=float(d["Latitude"]) if has_coords else None,
            lon=float(d["Longitude"]) if has_coords else None,
            imputed=False,
        )
    G.add_edges_from((str(u), str(v)) for u, v in raw.edges() if u != v)

    if G.number_of_nodes() == 0 or not nx.is_connected(G):
        raise ValueError("Graf jest pusty lub niespojny")

    impute_coords(G)

    for u, v in G.edges:
        a, b = G.nodes[u], G.nodes[v]
        km = haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
        G[u][v]["length_km"] = km
        G[u][v]["weight"] = link_delay_ms(km)
    return G


def load_topology(name, data_dir=DATA_DIR):
    """Read data/raw/<name>.graphml and return a weighted graph (see module docstring)."""
    raw = nx.read_graphml(Path(data_dir) / f"{name}.graphml")
    n = raw.number_of_nodes()
    missing = sum(1 for _, d in raw.nodes(data=True) if "Latitude" not in d or "Longitude" not in d)
    if n and missing / n > MAX_MISSING_COORDS_FRAC:
        raise ValueError(
            f"{name}: brak wspolrzednych dla {missing}/{n} wezlow "
            f"(limit {MAX_MISSING_COORDS_FRAC:.0%})"
        )
    return build_graph(raw)
