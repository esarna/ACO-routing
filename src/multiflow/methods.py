"""Routing niezależnymi najkrótszymi trasami i wspólny zapis historii poprawy rozwiązania."""
import time

from src.multiflow.model import evaluate


def shortest(instance):
    """Każdy przepływ na swojej najkrótszej trasie (pierwszy kandydat), jak w routingu Dijkstrą."""
    return evaluate(instance, tuple(0 for _ in instance.flows))


def history_entry(construction, t0, solution):
    return [construction, round((time.perf_counter() - t0) * 1000, 4), float(solution.mlu), solution.delay]
