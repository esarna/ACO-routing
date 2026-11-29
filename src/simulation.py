import random

import networkx as nx

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.metrics import cost_ratio, time_metrics
from src.structures_and_data.result import RouteResult


class StableAntColony(AntColonyRouteFinder):
    """ACO, w którym każda mrówka ma własny ciąg losowy z (seed, faza, iteracja, numer mrówki).

    W zwykłym ACO wszystkie mrówki losują z jednego ciągu. Gdy po zmianie parametru jedna z nich zrobi
    inną liczbę kroków, wszystkie następne dostają inne liczby i cały przebieg się rozjeżdża. Tutaj
    zmiana dotyczy tylko tej mrówki, więc przy podobnych parametrach przebieg jest podobny. Przebieg
    po awarii nie zależy też od tego, ile losowań było przed nią.
    """

    def __init__(self, graph, seed=0, **params):
        super().__init__(graph, seed=seed, **params)
        self.seed = seed
        self.phase = "before"
        self.iteration = 0
        self.ant_rngs = iter(())

    def find_route(self, start, target, num_ants=20, num_iterations=50):
        # generatory powstają przed pomiarem czasu w find_route()
        first = self.iteration
        self.iteration += num_iterations
        self.ant_rngs = iter([random.Random(f"{self.seed}/{self.phase}/{iteration}/{ant}")
                              for iteration in range(first, self.iteration) for ant in range(num_ants)])
        return super().find_route(start, target, num_ants=num_ants, num_iterations=num_iterations)

    def reroute(self, new_graph, start, target, num_ants=10, num_iterations=10):
        self.phase, self.iteration = "after", 0
        return super().reroute(new_graph, start, target, num_ants=num_ants, num_iterations=num_iterations)

    def _construct_ant_path(self, start, target):
        self.rng = next(self.ant_rngs)
        return super()._construct_ant_path(start, target)


def failure_candidates(path, failure_kind):
    """Elementy trasy, które można uszkodzić: łącza (końce w stałej kolejności) albo węzły pośrednie."""
    if failure_kind not in ("edge", "node"):
        raise ValueError(f"Nieznany rodzaj awarii: {failure_kind}")
    if path is None:
        return []
    if failure_kind == "edge":
        return [tuple(sorted(edge)) for edge in zip(path, path[1:])]
    return path[1:-1]


def choose_failed_element(dijkstra_path, aco_path, failure_kind, seed, excluded=()):
    """Zwraca (element, źródło) albo (None, None), jeśli nie ma czego uszkodzić.

    Źródło to pierwsza możliwość, która ma kandydatów:
    - "common": element wspólny dla tras Dijkstry i ACO,
    - "aco": element trasy ACO,
    - "dijkstra": tylko gdy na trasie ACO nie ma czego uszkodzić (ACO nie znalazło trasy albo, przy
      awarii węzła, jego trasa nie ma węzłów pośrednich).

    Każdy element ma stałą pozycję losową z (seed, element) i wybierany jest ten z najmniejszą. Dzięki
    temu mała zmiana trasy ACO zwykle nie zmienia awarii, a każdy kandydat ma taką samą szansę.
    """
    on_dijkstra, on_aco = ([e for e in failure_candidates(path, failure_kind) if e not in excluded]
                           for path in (dijkstra_path, aco_path))
    common = [element for element in on_aco if element in on_dijkstra]
    for source, candidates in (("common", common), ("aco", on_aco), ("dijkstra", on_dijkstra)):
        if candidates:
            return min(candidates, key=lambda e: random.Random(f"{seed}/{e}").random()), source
    return None, None


def graph_after_failure(graph, failed_edges=(), failed_nodes=()):
    return nx.restricted_view(graph, failed_nodes, failed_edges)


def apply_failure(graph, failure_kind, failed_element):
    if failure_kind == "edge":
        return graph_after_failure(graph, failed_edges=[failed_element])
    if failure_kind == "node":
        return graph_after_failure(graph, failed_nodes=[failed_element])
    raise ValueError(f"Nieznany rodzaj awarii: {failure_kind}")


def result_row(scenario, algorithm, phase, result, optimal_cost, route_survived=None):
    found = result.path is not None
    return {
        **scenario,
        "algorithm": algorithm,
        "phase": phase,
        "path": result.path,
        "cost": result.cost if found else None,
        **time_metrics(result, optimal_cost),
        "optimal_cost": optimal_cost,
        "cost_ratio": cost_ratio(result.cost, optimal_cost),
        "disconnected": optimal_cost is None,
        "route_survived": route_survived,
    }


def run_scenario(graph, topology, source, target, failure_kind, seed,
                 aco_params=None, num_ants=20, num_iterations=50,
                 reroute_ants=10, reroute_iterations=10):
    dijkstra_before = dijkstra(graph, source, target)
    aco = StableAntColony(graph, seed=seed, **(aco_params or {}))
    aco_before = aco.find_route(source, target, num_ants=num_ants, num_iterations=num_iterations)

    failed_element, failure_source = choose_failed_element(dijkstra_before.path, aco_before.path,
                                                           failure_kind, seed)

    scenario = {
        "topology": topology,
        "source": source,
        "target": target,
        "seed": seed,
        "failure_kind": failure_kind,
        "failed_element": failed_element,
        "failure_source": failure_source,
    }
    optimal_before = dijkstra_before.cost if dijkstra_before.path is not None else None
    rows = [
        result_row(scenario, "dijkstra", "before", dijkstra_before, optimal_before),
        result_row(scenario, "aco", "before", aco_before, optimal_before),
    ]
    if failed_element is None:
        return rows

    failed_graph = apply_failure(graph, failure_kind, failed_element)
    dijkstra_after = dijkstra(failed_graph, source, target)
    aco_after = aco.reroute(failed_graph, source, target,
                            num_ants=reroute_ants, num_iterations=reroute_iterations)
    # możliwe tylko przy awarii poza trasą ACO (źródło "dijkstra")
    route_survived = False
    if aco_before.path is not None and nx.is_path(failed_graph, aco_before.path):
        surviving_cost = nx.path_weight(failed_graph, aco_before.path, "weight")
        if surviving_cost < aco_after.cost:
            aco_after = RouteResult(aco_before.path, surviving_cost, aco_after.time, aco_after.history)
            route_survived = True

    optimal_after = dijkstra_after.cost if dijkstra_after.path is not None else None
    rows += [
        result_row(scenario, "dijkstra", "after", dijkstra_after, optimal_after),
        result_row(scenario, "aco", "after", aco_after, optimal_after, route_survived),
    ]
    if route_survived:
        # stara trasa działa od razu i już się nie zmienia, więc ACO nie traci na nią czasu
        rows[-1].update(time_ms=0.0, stable_iteration=0, first_route_time_ms=0.0)
        rows[-1]["adaptation_time_ms"] = 0.0 if rows[-1]["cost_ratio"] <= 1.05 else None
    return rows
