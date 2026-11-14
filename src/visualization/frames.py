"""Przebieg jednego scenariusza awarii rozpisany na klatki (jedna klatka = jedna iteracja ACO).

Liczy to samo co src/simulation.py: run_scenario(), ale ACO jest krokowane po jednej iteracji
(find_route(..., num_iterations=1)). Feromony i generator losowy zostają w obiekcie, więc wynik jest
taki sam jak przy jednym wywołaniu z N iteracjami. Nie zależy od pygame.
"""
import math
from dataclasses import dataclass

import networkx as nx

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.metrics import adaptation_iteration
from src.simulation import apply_failure, choose_failed_element
from src.structures_and_data.result import RouteResult


@dataclass
class Frame:
    phase: str                 # "before" albo "after"
    iteration: int             # numer iteracji w fazie, od 1
    pheromones: dict           # frozenset({u, v}) -> feromon na łączu
    best_path: list | None     # najlepsza dotąd trasa ACO w tej fazie
    best_cost: float | None
    time_ms: float             # łączny czas ACO w tej fazie do tej iteracji
    route_survived: bool = False


@dataclass
class Simulation:
    graph: nx.Graph
    source: str
    target: str
    failure_kind: str
    failed_element: object
    failed_graph: object
    dijkstra_before: RouteResult
    dijkstra_after: RouteResult | None
    frames: list
    num_iterations: int
    reroute_iterations: int

    def frames_before(self):
        return [f for f in self.frames if f.phase == "before"]

    def frames_after(self):
        return [f for f in self.frames if f.phase == "after"]

    def adaptation_iteration(self):
        """Pierwsza iteracja po awarii, w której ACO jest w granicach 5% od optimum."""
        if self.dijkstra_after is None or self.dijkstra_after.path is None:
            return None
        history = [{"iteration": f.iteration - 1, "best_cost": f.best_cost} for f in self.frames_after()]
        return adaptation_iteration(history, self.dijkstra_after.cost)


def pheromone_snapshot(aco):
    return {frozenset((u, v)): aco.pheromones[(u, v)] for u, v in aco.graph.edges()}


def run_phase(aco, phase, source, target, num_ants, num_iterations, first_step):
    frames = []
    best_path, best_cost, total_time = None, math.inf, 0.0
    for i in range(num_iterations):
        step = first_step if i == 0 else aco.find_route
        result = step(source, target, num_ants=num_ants, num_iterations=1)
        total_time += result.time
        if result.path is not None and result.cost < best_cost:
            best_path, best_cost = result.path, result.cost
        frames.append(Frame(phase, i + 1, pheromone_snapshot(aco), best_path,
                            None if best_path is None else best_cost, total_time))
    return frames


def simulate(graph, source, target, failure_kind, seed, aco_params=None,
             num_ants=20, num_iterations=50, reroute_ants=10, reroute_iterations=10):
    dijkstra_before = dijkstra(graph, source, target)
    aco = AntColonyRouteFinder(graph, seed=seed, **(aco_params or {}))
    frames = run_phase(aco, "before", source, target, num_ants, num_iterations, aco.find_route)

    failed_element = choose_failed_element(dijkstra_before.path, failure_kind, seed)
    failed_graph = None
    dijkstra_after = None
    if failed_element is not None:
        failed_graph = apply_failure(graph, failure_kind, failed_element)
        dijkstra_after = dijkstra(failed_graph, source, target)

        def reroute(s, t, num_ants, num_iterations):
            return aco.reroute(failed_graph, s, t, num_ants=num_ants, num_iterations=num_iterations)

        after = run_phase(aco, "after", source, target, reroute_ants, reroute_iterations, reroute)

        # jak w run_scenario(): stara trasa ACO zostaje, jeśli przetrwała awarię i jest tańsza
        old_path = frames[-1].best_path
        if old_path is not None and nx.is_path(failed_graph, old_path):
            surviving_cost = nx.path_weight(failed_graph, old_path, "weight")
            for frame in after:
                if frame.best_cost is None or surviving_cost < frame.best_cost:
                    frame.best_path, frame.best_cost = old_path, surviving_cost
                    frame.route_survived = True
        frames += after

    return Simulation(graph, source, target, failure_kind, failed_element, failed_graph,
                      dijkstra_before, dijkstra_after, frames, num_iterations, reroute_iterations)
