import random

import networkx as nx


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
