import networkx as nx

from src.structures_and_data.pairs import sample_pairs


def test_sample_pairs_returns_distinct_reproducible_pairs():
    graph = nx.relabel_nodes(nx.complete_graph(4), str)

    pairs = sample_pairs(graph, n_pairs=12, seed=0)

    assert len(pairs) == 12
    assert len(set(pairs)) == 12
    assert all(source != target for source, target in pairs)
    assert pairs == sample_pairs(graph, n_pairs=12, seed=0)
