"""Przebieg jednego scenariusza awarii rozpisany na kroki obu algorytmów. Nie zależy od pygame.

- Dijkstra: jeden krok = zdjęcie jednego węzła z kolejki i sprawdzenie jego łączy. Ślad liczy
  dijkstra_trace(), czyli kopia src/algorithms/dijkstra/dijkstra.py zapisująca stan po każdym kroku.
  Trasa, koszt i czas w tabeli pochodzą z oryginalnej dijkstra().
- ACO: jeden krok = jedna iteracja (find_route(..., num_iterations=1)). Feromony i numer iteracji
  zostają w obiekcie StableAntColony, więc wynik jest taki sam jak w src/simulation.py: run_scenario().
- Oś czasu (ticks): w każdej fazie oba algorytmy robią po jednym kroku na tick. Ten, który skończy
  wcześniej, stoi na swoim ostatnim kroku. Krok 0 / iteracja 0 to stan początkowy fazy (Dijkstra:
  w kolejce tylko źródło; ACO: feromony przed wyjściem mrówek).
"""
import heapq
import math
from dataclasses import dataclass

import networkx as nx

from src.algorithms.dijkstra.dijkstra import dijkstra
from src.metrics import adaptation_iteration
from src.simulation import StableAntColony, apply_failure, choose_failed_element

ACO_DEFAULTS = {"alpha": 1.0, "beta": 2.0, "rho": 0.1, "q": 100.0}


@dataclass
class DijkstraStep:
    current: str | None        # węzeł zdjęty z kolejki w tym kroku (None w kroku 0)
    distance: float            # jego odległość od źródła
    visited: frozenset         # węzły z ustaloną odległością (łącznie z current)
    frontier: frozenset        # węzły w kolejce (odległość tymczasowa)
    tree: tuple                # łącza (prev[v], v) drzewa najkrótszych ścieżek
    checked: tuple             # łącza (current, v) sprawdzone w tym kroku


@dataclass
class DijkstraTrace:
    steps: list
    path: list | None
    cost: float
    time: float                # czas oryginalnej dijkstra() w ms


@dataclass
class Frame:
    phase: str                 # "before" albo "after"
    iteration: int             # numer iteracji w fazie; 0 = stan przed pierwszą iteracją
    pheromones: dict           # frozenset({u, v}) -> feromon na łączu
    best_path: list | None     # najlepsza dotąd trasa ACO w tej fazie
    best_cost: float | None
    time_ms: float             # czas ACO w tej fazie do ostatniej jak dotąd zmiany najlepszej trasy
    stable_iteration: int | None = None   # iteracja, w której ta trasa została znaleziona
    route_survived: bool = False


@dataclass
class Tick:
    phase: str
    dijkstra_step: int         # indeks w trace.steps danej fazy
    aco_frame: int             # indeks w Simulation.frames


@dataclass
class Simulation:
    graph: nx.Graph
    source: str
    target: str
    failure_kind: str
    failed_element: object
    failure_source: str | None # "common", "aco" albo "dijkstra", patrz choose_failed_element()
    failed_graph: object
    dijkstra_before: DijkstraTrace
    dijkstra_after: DijkstraTrace | None
    frames: list
    ticks: list
    aco_params: dict
    num_ants: int
    num_iterations: int
    reroute_ants: int
    reroute_iterations: int

    def frames_before(self):
        return [f for f in self.frames if f.phase == "before"]

    def frames_after(self):
        return [f for f in self.frames if f.phase == "after"]

    def trace(self, phase):
        return self.dijkstra_before if phase == "before" else self.dijkstra_after

    def failure_tick(self):
        """Indeks pierwszego ticku po awarii albo None, jeśli awarii nie ma."""
        return next((i for i, tick in enumerate(self.ticks) if tick.phase == "after"), None)

    def adaptation_iteration(self):
        """Pierwsza iteracja po awarii, w której ACO jest w granicach 5% od optimum."""
        if self.dijkstra_after is None or self.dijkstra_after.path is None:
            return None
        history = [{"iteration": f.iteration - 1, "best_cost": f.best_cost}
                   for f in self.frames_after() if f.iteration > 0]
        return adaptation_iteration(history, self.dijkstra_after.cost)


def dijkstra_trace(graph, source, target, weight="weight"):
    """Ten sam algorytm co dijkstra() (ta sama kolejność w kopcu), ale zapisuje stan po każdym kroku."""
    dist = {source: 0}
    prev = {}
    visited = set()
    heap = [(0, 0, source)]
    counter = 1
    steps = [DijkstraStep(None, 0.0, frozenset(), frozenset({source}), (), ())]
    while heap:
        d, _, u = heapq.heappop(heap)
        if u in visited:
            continue
        visited.add(u)
        checked = []
        if u != target:
            for v, data in graph[u].items():
                if v in visited:
                    continue
                checked.append((u, v))
                new = d + data.get(weight, 1)
                if new < dist.get(v, math.inf):
                    dist[v] = new
                    prev[v] = u
                    heapq.heappush(heap, (new, counter, v))
                    counter += 1
        steps.append(DijkstraStep(u, d, frozenset(visited), frozenset(set(dist) - visited),
                                  tuple((p, v) for v, p in prev.items()), tuple(checked)))
        if u == target:
            break

    result = dijkstra(graph, source, target, weight)
    return DijkstraTrace(steps, result.path, result.cost, result.time)


def pheromone_snapshot(aco):
    return {frozenset((u, v)): aco.pheromones[(u, v)] for u, v in aco.graph.edges()}


def run_phase(aco, phase, source, target, num_ants, num_iterations, first_step, initial_pheromones):
    frames = [Frame(phase, 0, initial_pheromones, None, None, 0.0)]
    best_path, best_cost, total_time, stable_time = None, math.inf, 0.0, 0.0
    stable_iteration = None
    for i in range(num_iterations):
        step = first_step if i == 0 else aco.find_route
        result = step(source, target, num_ants=num_ants, num_iterations=1)
        total_time += result.time
        if result.path is not None and result.cost < best_cost:
            best_path, best_cost, stable_time = result.path, result.cost, total_time
            stable_iteration = i + 1
        frames.append(Frame(phase, i + 1, pheromone_snapshot(aco), best_path,
                            None if best_path is None else best_cost, stable_time, stable_iteration))
    return frames


def build_ticks(phases):
    ticks = []
    offset = 0
    for phase, trace, frames in phases:
        for i in range(max(len(trace.steps), len(frames))):
            ticks.append(Tick(phase, min(i, len(trace.steps) - 1), offset + min(i, len(frames) - 1)))
        offset += len(frames)
    return ticks


def simulate(graph, source, target, failure_kind, seed, aco_params=None,
             num_ants=20, num_iterations=50, reroute_ants=10, reroute_iterations=10):
    params = {**ACO_DEFAULTS, **(aco_params or {})}
    dijkstra_before = dijkstra_trace(graph, source, target)
    aco = StableAntColony(graph, seed=seed, **params)
    before = run_phase(aco, "before", source, target, num_ants, num_iterations, aco.find_route,
                       pheromone_snapshot(aco))
    phases = [("before", dijkstra_before, before)]
    frames = list(before)

    failed_element, failure_source = choose_failed_element(dijkstra_before.path, before[-1].best_path,
                                                           failure_kind, seed)
    failed_graph = None
    dijkstra_after = None
    if failed_element is not None:
        failed_graph = apply_failure(graph, failure_kind, failed_element)
        dijkstra_after = dijkstra_trace(failed_graph, source, target)

        def reroute(s, t, num_ants, num_iterations):
            return aco.reroute(failed_graph, s, t, num_ants=num_ants, num_iterations=num_iterations)

        # stan tuż po awarii: feromony sprzed awarii bez uszkodzonych łączy (tak robi reroute())
        surviving = {e: tau for e, tau in before[-1].pheromones.items() if failed_graph.has_edge(*e)}
        after = run_phase(aco, "after", source, target, reroute_ants, reroute_iterations, reroute, surviving)

        # jak w run_scenario(): stara trasa ACO zostaje, jeśli przetrwała awarię i jest tańsza
        old_path = before[-1].best_path
        if old_path is not None and nx.is_path(failed_graph, old_path):
            surviving_cost = nx.path_weight(failed_graph, old_path, "weight")
            for frame in after[1:]:
                if frame.best_cost is None or surviving_cost < frame.best_cost:
                    frame.best_path, frame.best_cost = old_path, surviving_cost
                    frame.time_ms, frame.stable_iteration, frame.route_survived = 0.0, 0, True
        phases.append(("after", dijkstra_after, after))
        frames += after

    return Simulation(graph, source, target, failure_kind, failed_element, failure_source,
                      failed_graph,
                      dijkstra_before, dijkstra_after, frames, build_ticks(phases), params,
                      num_ants, num_iterations, reroute_ants, reroute_iterations)
