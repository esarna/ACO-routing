"""Metodologia eksperymentu parametrów: każda konfiguracja ACO dostaje dokładnie ten sam scenariusz awarii."""
import random

import networkx as nx
import pytest

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.experiments import aco_parameters
from src.experiments.aco_memory import compare_warm_cold
from src.experiments.aco_parameters import (BASELINE, FIXED_FAILURE_SOURCE, build_scenarios, choose_fixed_failure,
                                            configurations, run_configuration, scenario_failure)
from src.simulation import failure_candidates
from src.structures_and_data.topology import load_topology

CONFIGS = {
    "baseline": BASELINE,
    "alpha": {**BASELINE, "alpha": 0.25},
    "beta": {**BASELINE, "beta": 0.5},
    "rho": {**BASELINE, "rho": 0.3},
    "q": {**BASELINE, "q": 0.01},
    "low": {**BASELINE, "alpha": 0.5, "beta": 0.5, "q": 0.01},
}
TIMES = ("time_ms", "first_route_time_ms", "adaptation_time_ms", "total_time_ms", "dijkstra_time_ms")


@pytest.fixture(scope="module")
def ans():
    graph = load_topology("Ans")
    scenarios, counts = build_scenarios(graph, "Ans", 4)
    return graph, scenarios, counts


def without_times(row):
    return {key: value for key, value in row.items() if key not in TIMES}


def test_scenario_stores_one_failure_from_dijkstra_route(ans):
    graph, scenarios, _ = ans
    assert scenarios
    for scenario in scenarios:
        assert scenario["failure_source"] == FIXED_FAILURE_SOURCE
        assert scenario["failed_element"] in failure_candidates(scenario["dijkstra_path"], scenario["failure_kind"])
        assert scenario["failed_element"] not in scenario["rejected_elements"]
        after = dijkstra(scenario_failure(graph, scenario), scenario["source"], scenario["target"])
        assert after.path is not None and after.cost == scenario["optimal_after"]


def test_scenarios_are_deterministic_and_ids_contain_element(ans):
    graph, scenarios, _ = ans
    again, _ = build_scenarios(graph, "Ans", 4)
    assert [s["scenario_id"] for s in again] == [s["scenario_id"] for s in scenarios]
    for scenario in scenarios:
        element = scenario["failed_element"]
        shown = "-".join(element) if scenario["failure_kind"] == "edge" else element
        assert scenario["scenario_id"].startswith(f"Ans|{scenario['source']}->{scenario['target']}|")
        assert scenario["scenario_id"].endswith(f"{scenario['failure_kind']}:{shown}")


@pytest.mark.parametrize("seed", [0, 3])
def test_every_configuration_gets_the_same_failure_and_scenario_id(ans, seed):
    graph, scenarios, _ = ans
    for scenario in scenarios:
        rows = [run_configuration(graph, scenario, {**config, "reroute_ants": 10}, seed)
                for config in CONFIGS.values()]
        for field in ("scenario_id", "failed_element", "failure_source", "optimal_cost"):
            assert len({str(row[field]) for row in rows}) == 1, field
        assert rows[0]["failed_element"] == scenario["failed_element"]


def test_failure_does_not_depend_on_aco_seed(ans):
    graph, scenarios, _ = ans
    scenario = scenarios[0]
    elements = {run_configuration(graph, scenario, BASELINE, seed)["failed_element"] for seed in range(4)}
    assert elements == {scenario["failed_element"]}


def test_configuration_order_does_not_change_results(ans):
    graph, scenarios, _ = ans
    configs = configurations()[:5]

    def run(order):
        return {config["config"]: without_times(run_configuration(graph, scenarios[0], config, 1)) for config in order}

    assert run(configs) == run(list(reversed(configs)))


def test_all_configurations_get_the_same_input_seeds(ans, monkeypatch):
    graph, scenarios, _ = ans
    seen = []

    class Recording(AntColonyRouteFinder):
        def __init__(self, *args, seed=None, **kwargs):
            super().__init__(*args, seed=seed, **kwargs)
            seen.append(("init", seed, self.rng.getstate()))

        def reroute(self, *args, **kwargs):
            seen.append(("reroute", None, self.rng.getstate()))
            return super().reroute(*args, **kwargs)

    monkeypatch.setattr(aco_parameters, "AntColonyRouteFinder", Recording)
    for config in configurations():
        seen.clear()
        run_configuration(graph, scenarios[0], config, 2)
        assert seen == [("init", 2, random.Random(2).getstate()),
                        ("reroute", None, random.Random(1002).getstate())], config["config"]


def triangle_with_bridge():
    """s-a-t to najkrótsza trasa; a-t to most (t ma tylko tego sąsiada), s-a da się obejść przez b."""
    graph = nx.Graph()
    graph.add_weighted_edges_from([("s", "a", 1.0), ("a", "t", 1.0), ("s", "b", 5.0), ("b", "a", 5.0)])
    return graph


def test_cut_element_is_replaced_by_next_candidate():
    graph = triangle_with_bridge()
    path = dijkstra(graph, "s", "t").path
    replaced = False
    for seed in range(20):
        element, after, rejected = choose_fixed_failure(graph, "s", "t", path, "edge", seed)
        assert element == ("a", "s")
        assert after.path == ["s", "b", "a", "t"]
        assert rejected in ([], [("a", "t")])
        replaced |= bool(rejected)
    assert replaced, "w żadnym seedzie odcinające łącze nie było pierwsze, test niczego nie sprawdził"


def test_scenario_is_dropped_when_every_candidate_disconnects():
    graph = triangle_with_bridge()
    scenarios, counts = build_scenarios(graph, "toy", 1, pairs=[("s", "t")])
    by_kind = counts.set_index("failure_kind")
    assert by_kind.loc["node", "disconnected"] == 1          # jedyny węzeł pośredni "a" odcina cel
    assert by_kind.loc["edge", "kept"] == 1
    assert [s["failed_element"] for s in scenarios] == [("a", "s")]


def test_warm_and_cold_use_identical_failure_in_memory_experiment():
    graph = load_topology("Ans")
    rows, skip = compare_warm_cold(graph, "Ans", "4", "5", "edge", seed=0, reroute_seed=1000)
    assert skip is None
    warm, cold = rows
    assert (warm["algorithm"], cold["algorithm"]) == ("aco_warm", "aco_cold")
    for field in ("failed_element", "failure_kind", "optimal_cost", "reroute_seed"):
        assert warm[field] == cold[field]
