import random


def sample_pairs(graph, n_pairs, seed):
    """Losuje n_pairs różnych par (źródło, cel) z grafu, powtarzalnie dla danego seed."""
    ran = random.Random(seed)
    nodes = sorted(graph.nodes)
    max_pairs = len(nodes) * (len(nodes) - 1)
    if n_pairs > max_pairs:
        raise ValueError(f"Graf ma tylko {max_pairs} różnych par (źródło, cel), zażądano {n_pairs}")

    pairs = []
    seen = set()
    while len(pairs) < n_pairs:
        pair = tuple(ran.sample(nodes, 2))
        if pair not in seen:
            seen.add(pair)
            pairs.append(pair)
    return pairs
