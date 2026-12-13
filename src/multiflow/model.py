"""Przepływy, trasy kandydackie i ocena przydziału (single-path multicommodity flow).

Przepustowość łącza jest wspólna dla obu kierunków. Rozwiązania porównujemy leksykograficznie: (MLU, D).
"""
from dataclasses import dataclass
from fractions import Fraction
from itertools import islice

import networkx as nx

CAPACITY = 100          # Mb/s
K_PATHS = 5
DELAY_DIGITS = 6        # ta sama suma policzona w innej kolejności ma dawać remis


@dataclass(frozen=True)
class Flow:
    id: int
    source: str
    target: str
    demand: int


@dataclass(frozen=True)
class Candidate:
    nodes: tuple
    edges: tuple        # indeksy w Instance.edges
    cost: float


@dataclass
class Instance:
    flows: list
    edges: list
    capacity: list
    candidates: list
    disconnected: list  # id przepływów bez żadnej trasy


@dataclass(frozen=True)
class Solution:
    choice: tuple       # indeks trasy kandydackiej każdego przepływu
    mlu: Fraction
    delay: float
    overloaded: int     # łącza z L_e > C_e
    excess: int         # suma max(0, L_e - C_e) [Mb/s]
    loads: tuple

    def key(self):
        return self.mlu, self.delay


def edge_key(u, v):
    return (u, v) if str(u) <= str(v) else (v, u)


def without_edge(graph, edge):
    damaged = graph.copy()
    damaged.remove_edge(*edge)
    return damaged


def candidate_paths(graph, source, target, k=K_PATHS):
    """Do k najkrótszych tras prostych (algorytm Yena w NetworkX)."""
    if not nx.has_path(graph, source, target):
        return []
    return [tuple(path) for path in islice(nx.shortest_simple_paths(graph, source, target, weight="weight"), k)]


def build_instance(graph, flows, k=K_PATHS, capacity=CAPACITY):
    """capacity: jedna liczba dla wszystkich łączy albo słownik łącze -> C."""
    edges = sorted(edge_key(u, v) for u, v in graph.edges)
    index = {edge: i for i, edge in enumerate(edges)}
    caps = [capacity[edge] if isinstance(capacity, dict) else capacity for edge in edges]
    if any(not isinstance(c, int) or c <= 0 for c in caps):
        raise ValueError("przepustowości muszą być dodatnimi liczbami całkowitymi")
    candidates, disconnected = [], []
    for flow in flows:
        if not isinstance(flow.demand, int) or flow.demand <= 0:
            raise ValueError(f"przepływ {flow.id}: zapotrzebowanie musi być dodatnią liczbą całkowitą")
        paths = candidate_paths(graph, flow.source, flow.target, k)
        if not paths:
            disconnected.append(flow.id)
        own = []
        for path in paths:
            if not nx.is_simple_path(graph, list(path)):
                raise ValueError(f"przepływ {flow.id}: niepoprawna trasa {path}")
            hops = [index[edge_key(u, v)] for u, v in zip(path, path[1:])]
            cost = sum(graph[u][v]["weight"] for u, v in zip(path, path[1:]))
            own.append(Candidate(path, tuple(hops), cost))
        if len({c.nodes for c in own}) != len(own):
            raise ValueError(f"przepływ {flow.id}: powtórzone trasy kandydackie")
        candidates.append(own)
    return Instance(list(flows), edges, caps, candidates, disconnected)


def max_utilization(loads, capacity):
    """max L_e / C_e porównywane na liczbach całkowitych, bez błędów zaokrągleń."""
    best_l, best_c = 0, 1
    for load, cap in zip(loads, capacity):
        if load * best_c > best_l * cap:
            best_l, best_c = load, cap
    return Fraction(best_l, best_c)


def route_delay(instance, choice):
    total = sum(flow.demand * instance.candidates[i][p].cost for i, (flow, p) in enumerate(zip(instance.flows, choice)))
    return round(total, DELAY_DIGITS)


def evaluate(instance, choice):
    if instance.disconnected:
        raise ValueError(f"przepływy bez trasy: {instance.disconnected}")
    if len(choice) != len(instance.flows):
        raise ValueError("przydział musi mieć dokładnie jedną trasę na przepływ")
    loads = [0] * len(instance.edges)
    for i, p in enumerate(choice):
        demand = instance.flows[i].demand
        for e in instance.candidates[i][p].edges:
            loads[e] += demand
    over = [load - cap for load, cap in zip(loads, instance.capacity) if load > cap]
    return Solution(tuple(choice), max_utilization(loads, instance.capacity), route_delay(instance, choice),
                    len(over), sum(over), tuple(loads))
