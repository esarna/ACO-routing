"""Przebieg demonstracji rozpisany na iteracje ACO, zgodnie z protokołem eksperymentów C-E. Nie zależy od pygame.

Fazy: 0 = przed awarią, k = po awarii k. Awaria pojedyncza (łącze albo węzeł) to scenariusz walidacji etapu C
(build_scenarios: element trasy Dijkstry, niezależny od ACO, nie odcina celu). Trzy awarie to sekwencja
etapu E (failure_sequence: kumulujące się łącza). Dijkstra liczy optimum od nowa w każdej fazie.

ACO (AntColonyRouteFinder, bez zmian w algorytmie):
- przed awarią: AntColonyRouteFinder(graf, seed), budżet przed awarią,
- warm: obiekt z seedem 1000 + seed i kopią feromonów z treningu; w fazie k losowanie Random(1000 * k + seed),
  reroute() na grafie po awariach 1..k (feromon uszkodzonych elementów znika, reszta zostaje),
- cold: w fazie k nowy obiekt AntColonyRouteFinder(graf po awariach, seed=1000 * k + seed).
Żaden wariant nie dostaje z urzędu poprzedniej trasy: najlepsza trasa fazy to najlepsza trasa znaleziona
w tej fazie. Jedna klatka = jedna iteracja (find_route(..., 1)); wynik jest taki sam jak jedno wywołanie na
cały budżet (test_stepping_reproduces_experiment_rows). Czasów z tego przebiegu nie pokazujemy jako czasu
obliczeń: krokowe wywołania i zapis ścieżek dokładają narzut.

Ścieżki mrówek zapisuje RecordingColony: na czas budowy jednej ścieżki podstawia graf, który notuje węzły,
z których mrówka wybierała następny krok. Losowanie, kolejność operacji i feromon są te same
(test_recording_does_not_change_results).
"""
import heapq
import math
import random
from dataclasses import dataclass, field

import networkx as nx

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.experiments.aco_multi_failure import FINAL_CONFIG, failure_sequence
from src.experiments.aco_parameters import FAILURE_SEED, build_scenarios
from src.experiments.aco_tuning import PRE_ANTS, PRE_ITERATIONS, REROUTE_ANTS, REROUTE_ITERATIONS
from src.simulation import graph_after_failure

RESEARCH_BUDGET = {"ants": PRE_ANTS, "iterations": PRE_ITERATIONS,
                   "reroute_ants": REROUTE_ANTS, "reroute_iterations": REROUTE_ITERATIONS}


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
    time: float                # czas oryginalnej dijkstra() w ms (pojedynczy pomiar, nie oficjalny)


@dataclass
class Frame:
    phase: int                 # 0 = przed awarią, k = po awarii k
    iteration: int             # 0 = stan na początku fazy, przed pierwszą iteracją
    pheromones: dict           # frozenset({u, v}) -> feromon na działającym łączu
    walks: tuple               # ścieżki mrówek tej iteracji: (węzły, czy doszła do celu)
    best_path: list | None     # najlepsza trasa znaleziona w tej fazie do tej iteracji
    best_cost: float | None
    best_iteration: int | None # iteracja, w której ją znaleziono

    @property
    def reached(self):
        return sum(ok for _, ok in self.walks)

    @property
    def improved(self):
        return self.iteration > 0 and self.best_iteration == self.iteration


@dataclass
class Phase:
    index: int
    graph: object              # graf po awariach 1..k (dla k = 0 graf wyjściowy)
    failed_edges: tuple        # wszystkie uszkodzone łącza do tej fazy
    failed_nodes: tuple
    new_failure: object        # element uszkodzony na początku tej fazy (None w fazie 0)
    optimum: DijkstraTrace
    ants: int
    iterations: int
    rng_seed: int              # seed losowania ACO w tej fazie
    baseline: dict             # feromon początkowy po parowaniu do początku fazy (bez śladów mrówek)
    frames: list = field(default_factory=list)

    @property
    def final(self):
        return self.frames[-1]


@dataclass
class Simulation:
    topology: str
    graph: nx.Graph
    source: str
    target: str
    pair_index: int | None     # numer pary walidacyjnej (None: para spoza walidacji)
    failure_kind: str          # "edge" albo "node"
    n_failures: int
    variant: str               # "warm" albo "cold"
    seed: int
    config: dict
    budget: dict
    phases: list
    status: str                # "complete", "no_failure" albo "no_next_failure"
    ticks: list = field(default_factory=list)   # (faza, iteracja) po kolei

    def __post_init__(self):
        self.ticks = [(p.index, f.iteration) for p in self.phases for f in p.frames]

    def frame(self, tick):
        phase, iteration = self.ticks[tick]
        return self.phases[phase].frames[iteration]

    def phase_start(self, phase):
        return self.ticks.index((phase, 0))

    def research_config(self):
        return self.config == FINAL_CONFIG and self.budget == RESEARCH_BUDGET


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


class _WalkLog:
    """Graf widziany przez jedną mrówkę: przekazuje wszystko dalej i notuje węzły, z których wybierała krok."""

    def __init__(self, graph, walk):
        self._graph, self._walk = graph, walk

    def __len__(self):
        return len(self._graph)

    def __getitem__(self, node):
        return self._graph[node]

    def neighbors(self, node):
        self._walk.append(node)
        return self._graph.neighbors(node)


class RecordingColony(AntColonyRouteFinder):
    """AntColonyRouteFinder, który zapisuje ścieżkę każdej mrówki (także tej, która utknęła)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.walks = []

    def _construct_ant_path(self, start, target):
        graph, walk = self.graph, []
        self.graph = _WalkLog(graph, walk)
        try:
            path = super()._construct_ant_path(start, target)
        finally:
            self.graph = graph
        self.walks.append((tuple(path) if path is not None else tuple(walk), path is not None))
        return path


def snapshot(pheromones, graph):
    return {frozenset((u, v)): pheromones[(u, v)] for u, v in graph.edges()}


def run_phase(colony, phase, source, target, first_step):
    """Iteracje jednej fazy; first_step wykonuje pierwszą (find_route albo reroute)."""
    best_path, best_cost, best_iteration = None, math.inf, None
    for i in range(1, phase.iterations + 1):
        colony.walks = []
        step = first_step if i == 1 else colony.find_route
        result = step(source, target, phase.ants, 1)
        if result.path is not None and result.cost < best_cost:
            best_path, best_cost, best_iteration = result.path, result.cost, i
        phase.frames.append(Frame(phase.index, i, snapshot(colony.pheromones, colony.graph), tuple(colony.walks),
                                  best_path, None if best_path is None else best_cost, best_iteration))


def failures_for(graph, topology, source, target, pair_index, pairs, failure_kind, n_failures):
    """[(uszkodzone łącza, uszkodzone węzły, nowy element)] dla faz 1..n i status. Bez udziału ACO.

    Para walidacyjna (pair_index) dostaje dokładnie scenariusz z eksperymentu (seed awarii = numer pary).
    Para spoza walidacji: ta sama reguła z seedem awarii pary nr 0.
    """
    index = 0 if pair_index is None else pair_index
    if n_failures == 1:
        scenario_pairs = [(source, target)] if pair_index is None else pairs
        if scenario_pairs[index] != (source, target):
            raise ValueError("para nie odpowiada numerowi pary walidacyjnej")
        scenarios, _ = build_scenarios(graph, topology, len(scenario_pairs), failure_kinds=(failure_kind,),
                                       pairs=scenario_pairs)
        own = [s for s in scenarios if (s["source"], s["target"]) == (source, target)]
        if not own:
            return [], "no_failure"
        element = own[0]["failed_element"]
        if failure_kind == "edge":
            return [((tuple(element),), (), tuple(element))], "complete"
        return [((), (element,), element)], "complete"
    if failure_kind != "edge":
        raise ValueError("sekwencja awarii obejmuje tylko łącza (jak w etapie E)")
    phases, status = failure_sequence(graph, source, target, FAILURE_SEED + index, n_failures)
    result = [(p["failed_edges"], (), p["failed_edge"]) for p in phases[1:]]
    return result, (status if result else "no_failure")


def simulate(topology, graph, source, target, pair_index=None, pairs=None, failure_kind="edge", n_failures=1,
             variant="warm", seed=0, config=None, budget=None):
    """Cały przebieg demonstracji. pairs: pary walidacyjne (potrzebne, gdy pair_index nie jest None)."""
    config = {**FINAL_CONFIG, **(config or {})}
    budget = {**RESEARCH_BUDGET, **(budget or {})}
    if variant not in ("warm", "cold"):
        raise ValueError(f"nieznany wariant {variant}")
    failures, status = failures_for(graph, topology, source, target, pair_index, pairs, failure_kind, n_failures)
    kept = 1 - config["rho"]

    trained = RecordingColony(graph, seed=seed, **config)
    initial = dict(trained.pheromones)
    phase0 = Phase(0, graph, (), (), None, dijkstra_trace(graph, source, target), budget["ants"],
                   budget["iterations"], seed, snapshot(initial, graph))
    phase0.frames.append(Frame(0, 0, snapshot(initial, graph), (), None, None, None))
    run_phase(trained, phase0, source, target, trained.find_route)
    phases = [phase0]

    warm, elapsed = None, budget["iterations"]
    for k, (failed_edges, failed_nodes, element) in enumerate(failures, start=1):
        view = graph_after_failure(graph, failed_edges=list(failed_edges), failed_nodes=list(failed_nodes))
        rng_seed = 1000 * k + seed
        if variant == "warm":
            if warm is None:
                warm = RecordingColony(graph, seed=1000 + seed, **config)
                warm.pheromones = dict(trained.pheromones)
            warm.rng = random.Random(rng_seed)
            colony = warm
            # stan tuż po awarii: reroute() usuwa feromon uszkodzonych elementów, reszta zostaje
            start = snapshot(warm.pheromones, view)
            baseline = {e: tau * kept ** elapsed for e, tau in snapshot(initial, view).items()}

            def first_step(s, t, ants, iterations, colony=warm, view=view):
                return colony.reroute(view, s, t, ants, iterations)
        else:
            colony = RecordingColony(view, seed=rng_seed, **config)
            start = snapshot(colony.pheromones, view)
            baseline = dict(start)
            first_step = colony.find_route
        phase = Phase(k, view, tuple(failed_edges), tuple(failed_nodes), element,
                      dijkstra_trace(view, source, target), budget["reroute_ants"], budget["reroute_iterations"],
                      rng_seed, baseline)
        phase.frames.append(Frame(k, 0, start, (), None, None, None))
        run_phase(colony, phase, source, target, first_step)
        phases.append(phase)
        elapsed += phase.iterations

    return Simulation(topology, graph, source, target, pair_index, failure_kind, n_failures, variant, seed, config,
                      budget, phases, status)


def trails(phase, frame, rho):
    """Feromon zostawiony przez mrówki: wartość na łączu minus wyparowany feromon początkowy."""
    remaining = (1 - rho) ** frame.iteration
    return {e: max(0.0, tau - phase.baseline[e] * remaining) for e, tau in frame.pheromones.items()}


def route_survives(path, graph):
    return path is not None and nx.is_path(graph, path)
