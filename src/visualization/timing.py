"""Czasy obliczeń do tabeli statystyk: z eksperymentów, a gdy ich nie ma, zmierzone na tym komputerze.

Pomiar powtarza przebieg z frames.simulate zwykłym AntColonyRouteFinder (bez zapisywania mrówek i bez
rysowania), z tymi samymi seedami, budżetem i grafami, więc trasy są identyczne. Wynik to mediana z REPEATS
powtórzeń. To pomiar poglądowy: wnioski opieramy na wynikach z results/.
"""
import random
import statistics
import time

from src.algorithms.aco.aco import AntColonyRouteFinder
from src.algorithms.dijkstra.dijkstra import dijkstra
from src.metrics import time_metrics
from src.visualization.official import PhaseTime, describe

REPEATS = 3
DIJKSTRA_REPEATS = 25           # jeden przebieg Dijkstry trwa ułamek ms, więc potrzeba więcej powtórzeń
LOCAL = "zmierzone na tym komputerze"


def replay(sim):
    """Wynik ACO w każdej fazie i czas przygotowania (cold: utworzenie nowej kolonii) w ms."""
    trained = AntColonyRouteFinder(sim.graph, seed=sim.seed, **sim.config)
    first = sim.phases[0]
    results = [(trained.find_route(sim.source, sim.target, first.ants, first.iterations), 0.0)]
    warm = AntColonyRouteFinder(sim.graph, seed=1000 + sim.seed, **sim.config)
    warm.pheromones = dict(trained.pheromones)
    for phase in sim.phases[1:]:
        if sim.variant == "warm":
            warm.rng = random.Random(phase.rng_seed)
            results.append((warm.reroute(phase.graph, sim.source, sim.target, phase.ants, phase.iterations), 0.0))
        else:
            start = time.perf_counter()
            cold = AntColonyRouteFinder(phase.graph, seed=phase.rng_seed, **sim.config)
            setup_ms = (time.perf_counter() - start) * 1000
            results.append((cold.find_route(sim.source, sim.target, phase.ants, phase.iterations), setup_ms))
    return results


def measure(sim, repeats=REPEATS):
    """PhaseTime dla każdej fazy, zmierzone teraz."""
    runs = [replay(sim) for _ in range(repeats)]
    times = []
    for k, phase in enumerate(sim.phases):
        metrics = [time_metrics(result, phase.optimum.cost, setup) for result, setup in (run[k] for run in runs)]

        def median(key, rows=metrics):
            return None if rows[0][key] is None else statistics.median(row[key] for row in rows)

        dijkstra_ms = statistics.median(dijkstra(phase.graph, sim.source, sim.target).time
                                        for _ in range(DIJKSTRA_REPEATS))
        times.append(PhaseTime(median("time_ms"), median("total_time_ms"), dijkstra_ms,
                               median("first_route_time_ms"), median("adaptation_time_ms")))
    return times


def describe_with_times(sim, *results):
    """Opis przebiegu z kompletem czasów. Nie mieszamy źródeł: brak choć jednej fazy = mierzymy wszystkie."""
    described = describe(sim, *results)
    if any(t is None for t in described.times):
        described.times, described.time_source = measure(sim), LOCAL
    return described
