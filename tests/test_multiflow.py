"""Testy modelu wielu przepływów i metod przydziału na małych grafach do sprawdzenia ręcznie."""
import random
from fractions import Fraction
from itertools import product
from pathlib import Path

import networkx as nx
import pytest

import pandas as pd

from src.experiments.multiflow import MULTIPLIERS, failure_edge, generate_flows, run_phase, scaled, scenarios
from src.experiments.aco_tuning import cached_topology
from src.multiflow.aco import AssignmentColony
from src.multiflow.methods import shortest
from src.multiflow.model import Flow, build_instance, edge_key, evaluate, without_edge


def graph(edges):
    g = nx.Graph()
    for u, v, w in edges:
        g.add_edge(u, v, weight=w)
    return g


def square():
    """Dwie trasy a-d: górna a-b-d (koszt 2) i dolna a-c-d (koszt 4)."""
    return graph([("a", "b", 1.0), ("b", "d", 1.0), ("a", "c", 2.0), ("c", "d", 2.0)])


def brute_force(instance):
    """Optimum przez przegląd wszystkich przydziałów (tylko bardzo małe instancje)."""
    best = None
    for choice in product(*(range(len(c)) for c in instance.candidates)):
        solution = evaluate(instance, choice)
        if best is None or solution.key() < best.key():
            best = solution
    return best


def run_all(instance, seed=0):
    return {
        "shortest": shortest(instance),
        "aco": AssignmentColony(instance, ants=5, iterations=10, seed=seed).run()["solution"],
        "optimum": brute_force(instance),
    }


def test_single_path_loads_mlu_and_delay():
    g = graph([("a", "b", 2.0), ("b", "c", 3.0)])
    inst = build_instance(g, [Flow(0, "a", "c", 30)])
    assert len(inst.candidates[0]) == 1
    for solution in run_all(inst).values():
        assert solution.choice == (0,)
        assert solution.loads == (30, 30)
        assert solution.mlu == Fraction(30, 100)
        assert solution.delay == pytest.approx(30 * 5.0)
        assert solution.overloaded == 0 and solution.excess == 0


def test_two_routes_sorted_by_delay():
    inst = build_instance(square(), [Flow(0, "a", "d", 10)])
    assert [c.nodes for c in inst.candidates[0]] == [("a", "b", "d"), ("a", "c", "d")]
    assert [c.cost for c in inst.candidates[0]] == [2.0, 4.0]
    # przy małym ruchu wszystkie metody wybierają krótszą trasę (równe MLU, mniejsze D)
    assert all(s.choice == (0,) for s in run_all(inst).values())


def test_joint_assignment_avoids_overload_of_shortest_path():
    flows = [Flow(0, "a", "d", 60), Flow(1, "a", "d", 60)]
    inst = build_instance(square(), flows)
    sp = shortest(inst)
    assert sp.mlu == Fraction(120, 100) and sp.overloaded == 2 and sp.excess == 40
    for name, solution in run_all(inst).items():
        if name != "shortest":
            assert solution.mlu == Fraction(60, 100), name
            assert sorted(solution.choice) == [0, 1], name
            assert solution.delay == pytest.approx(60 * 2 + 60 * 4)


def test_unavoidable_overload_is_reported_not_hidden():
    inst = build_instance(square(), [Flow(0, "a", "d", 150)])
    for solution in run_all(inst).values():
        assert solution.mlu == Fraction(3, 2)
        assert solution.overloaded == 2 and solution.excess == 100
        assert len(solution.choice) == 1          # przepływ nie jest pomijany


def test_different_capacities_and_demands():
    caps = {edge_key("a", "b"): 50, edge_key("b", "d"): 50, edge_key("a", "c"): 200, edge_key("c", "d"): 200}
    inst = build_instance(square(), [Flow(0, "a", "d", 60), Flow(1, "b", "d", 20)], capacity=caps)
    sp = shortest(inst)
    assert sp.mlu == Fraction(80, 50)                 # b-d niesie 60 + 20
    best = brute_force(inst)
    assert best.mlu == Fraction(20, 50)               # przepływ 0 dolną trasą, 1 bezpośrednio b-d
    assert AssignmentColony(inst, ants=5, iterations=10, seed=0).run()["solution"] == best


def test_failure_removes_edge_from_candidates():
    g = square()
    damaged = without_edge(g, ("a", "b"))
    assert g.has_edge("a", "b")                       # graf bazowy bez zmian
    inst = build_instance(damaged, [Flow(0, "a", "d", 10), Flow(1, "b", "c", 10)])
    assert edge_key("a", "b") not in inst.edges
    for cands in inst.candidates:
        for c in cands:
            assert all(damaged.has_edge(u, v) for u, v in zip(c.nodes, c.nodes[1:]))
    assert [c.nodes for c in inst.candidates[0]] == [("a", "c", "d")]


def test_disconnected_pair_is_recorded_and_not_optimised():
    g = without_edge(graph([("a", "b", 1.0), ("b", "c", 1.0)]), ("b", "c"))
    inst = build_instance(g, [Flow(0, "a", "b", 10), Flow(1, "a", "c", 10)])
    assert inst.disconnected == [1]
    with pytest.raises(ValueError):
        evaluate(inst, (0, 0))
    with pytest.raises(ValueError):
        AssignmentColony(inst)


def test_candidates_are_unique_simple_and_at_most_five():
    g = nx.grid_2d_graph(4, 4)
    g = nx.relabel_nodes(g, {n: f"{n[0]}{n[1]}" for n in g})
    for u, v in g.edges:
        g[u][v]["weight"] = 1.0 + (int(u) + int(v)) % 5 / 10
    inst = build_instance(g, [Flow(0, "00", "33", 5)])
    nodes = [c.nodes for c in inst.candidates[0]]
    assert len(nodes) == 5 and len(set(nodes)) == 5
    assert all(len(set(path)) == len(path) for path in nodes)
    costs = [c.cost for c in inst.candidates[0]]
    assert costs == sorted(costs)


def inst_graph(seed):
    rng = random.Random(seed)
    g = nx.grid_2d_graph(3, 3)
    g = nx.relabel_nodes(g, {n: f"{n[0]}{n[1]}" for n in g})
    for u, v in g.edges:
        g[u][v]["weight"] = float(rng.randint(1, 5))
    return g


def random_instance(seed, n_flows=4, k=3):
    rng = random.Random(seed)
    g = nx.grid_2d_graph(3, 3)
    g = nx.relabel_nodes(g, {n: f"{n[0]}{n[1]}" for n in g})
    for u, v in g.edges:
        g[u][v]["weight"] = float(rng.randint(1, 5))
    nodes = sorted(g)
    flows = []
    for i in range(n_flows):
        s, t = rng.sample(nodes, 2)
        flows.append(Flow(i, s, t, rng.randint(10, 60)))
    return build_instance(g, flows, k=k)


@pytest.mark.parametrize("seed", range(8))
def test_aco_never_beats_enumeration_and_shortest_is_dijkstra_cost(seed):
    inst = random_instance(seed)
    exact = brute_force(inst)
    for name, solution in run_all(inst, seed).items():
        assert solution.key() >= exact.key(), name
    aco = AssignmentColony(inst, ants=10, iterations=30, seed=seed).run()["solution"]
    assert aco.mlu == exact.mlu                      # 3^4 przydziałów: ACO znajduje optimum MLU
    g = inst_graph(seed)
    for flow, cands in zip(inst.flows, inst.candidates):
        assert cands[0].cost == pytest.approx(nx.dijkstra_path_length(g, flow.source, flow.target))


def test_pheromone_update_rewards_best_and_evaporates_rest():
    inst = build_instance(square(), [Flow(0, "a", "d", 60), Flow(1, "a", "d", 60)])
    colony = AssignmentColony(inst, rho=0.25)
    best = evaluate(inst, (0, 1))
    colony.update(best)
    assert colony.tau == [[1.0, 0.75], [0.75, 1.0]]
    colony.update(best)
    assert colony.tau[0] == pytest.approx([1.0, 0.5625])


def test_same_seed_gives_same_result():
    inst = random_instance(3, n_flows=6)
    runs = [AssignmentColony(inst, ants=4, iterations=5, seed=7).run() for _ in range(2)]
    assert runs[0]["solution"] == runs[1]["solution"]
    assert [h[0] for h in runs[0]["history"]] == [h[0] for h in runs[1]["history"]]


def test_history_is_monotone_and_counts_constructions():
    inst = random_instance(5, n_flows=6)
    run = AssignmentColony(inst, ants=3, iterations=4, seed=1).run()
    assert run["constructions"] == 12
    keys = [(Fraction(h[2]).limit_denominator(10 ** 6), h[3]) for h in run["history"]]
    assert keys == sorted(keys, reverse=True)
    assert run["history"][-1][2] == float(run["solution"].mlu)


def test_scenarios_are_deterministic_and_failure_keeps_pairs_connected():
    first, skipped = scenarios("Geant2010", prefix="test/", per_profile=2)
    again, _ = scenarios("Geant2010", prefix="test/", per_profile=2)
    assert first == again and len(first) == 4 and skipped >= 0
    graph = cached_topology("Geant2010")
    for _, profile, flows, edge in first:
        assert len(flows) == 20 and len({frozenset((f.source, f.target)) for f in flows}) == 20
        assert edge == failure_edge(graph, flows)
        assert all(nx.has_path(without_edge(graph, edge), f.source, f.target) for f in flows)
    hubbed = generate_flows(graph, "skupiony", "test/hub")
    ends = [v for f in hubbed for v in (f.source, f.target)]
    assert max(ends.count(v) for v in set(ends)) >= 5


def test_run_phase_on_real_topology():
    graph = cached_topology("Geant2010")
    _, _, units, edge = scenarios("Geant2010", prefix="test/", per_profile=1)[0][0]
    flows = scaled(units, 0.3)
    rows = run_phase(without_edge(graph, edge), flows, {"alpha": 1.0, "beta": 2.0, "rho": 0.1}, range(2),
                     constructions=20, ants=5)
    by = {(r["method"], r["seed"]): r for r in rows}
    assert len(rows) == 1 + 2 and set(by) == {("najkrótsze", -1), ("ACO", 0), ("ACO", 1)}
    for row in rows:
        assert row["assigned_flows"] == 20 and row["disconnected_flows"] == 0
        if row["method"] == "ACO":
            assert row["constructions"] == 20 and row["best_construction"] <= 20
            assert row["mlu"] <= by[("najkrótsze", -1)]["mlu"] * 1.5


def test_generator_reproduces_saved_scenarios():
    saved = pd.read_csv(Path(__file__).resolve().parent.parent / "data" / "multiflow" / "scenarios.csv")
    for topology in ("Geant2010", "Deltacom"):
        found, _ = scenarios(topology)
        rows = []
        for name, _, units, edge in found:
            for level, multiplier in MULTIPLIERS[topology].items():
                rows += [(name, level, f.id, f.source, f.target, f.demand, "|".join(edge))
                         for f in scaled(units, multiplier)]
        mine = saved[saved.topology == topology]
        assert rows == list(mine[["scenario", "level", "flow", "source", "target", "demand_mbps",
                                  "failed_edge"]].astype({"source": str, "target": str}).itertuples(index=False,
                                                                                                    name=None))



def test_first_candidate_is_the_project_dijkstra_path():
    from src.algorithms.dijkstra.dijkstra import dijkstra
    graph = cached_topology("Deltacom")
    name, _, units, edge = scenarios("Deltacom")[0][0]
    for g in (graph, without_edge(graph, edge)):
        inst = build_instance(g, units)
        for flow, cands in zip(units, inst.candidates):
            assert tuple(str(v) for v in dijkstra(g, flow.source, flow.target).path) == cands[0].nodes
