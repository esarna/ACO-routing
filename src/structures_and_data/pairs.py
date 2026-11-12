import random


def sample_pairs(graph, n_pairs, seed):
    """Losuje n_pairs par (źródło, cel) z grafu, powtarzalnie dla danego seed."""
    ran = random.Random(seed)
    nodes = sorted(graph.nodes)
    pairs = [tuple(ran.sample(nodes, 2)) for _ in range(n_pairs)]
    return pairs
